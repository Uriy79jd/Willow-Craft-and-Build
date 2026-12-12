class_name Bee
extends CharacterBody3D
## A round, fuzzy bee. Calm, it drifts about its hive. Angry (its hive was
## knocked down), it chases you and stings: a sharp buzz and a knock back
## (there's no health yet). It calms down after a while.

signal stung

const CALM_SPEED := 1.3
const ANGRY_SPEED := 5.2
const ANGRY_TIME := 22.0
const STING_REACH := 0.7

var hive: Beehive
var world: World
var angry_left := 0.0
var health := 2.0
var _model: Node3D
var _wings: Array[Node3D] = []
var _wander := Vector3.ZERO
var _wander_left := 0.0
var _back_off := 0.0
var _buzz_left := randf_range(1.0, 4.0)
var _age := randf() * 10.0
var _dead := false


func _ready() -> void:
	collision_layer = 16
	collision_mask = 0
	var shape := CollisionShape3D.new()
	var sphere := SphereShape3D.new()
	sphere.radius = 0.2
	shape.shape = sphere
	add_child(shape)
	_model = Beehive.load_model("bee")
	if _model != null:
		add_child(_model)
		for key in ["wing_l", "wing_r"]:
			var w := _model.find_child(key, true, false) as Node3D
			if w != null:
				_wings.append(w)


func anger() -> void:
	angry_left = ANGRY_TIME
	_buzz_left = 0.0


func hurt(damage: float, from: Vector3) -> bool:
	if _dead:
		return false
	health -= damage
	var away := (global_position - from).normalized()
	velocity = away * 6.0
	if health <= 0.0:
		_dead = true
		Debris.burst(get_parent(), global_position, &"", 8, Color(0.95, 0.78, 0.25))
		Sound.play(&"pickup", global_position, -4.0, 0.05, 1.6)
		queue_free()
	else:
		anger()
	return true


func _physics_process(delta: float) -> void:
	_age += delta
	for i in _wings.size():
		_wings[i].rotation.z = sin(_age * 60.0) * 0.6 * (1.0 if i == 0 else -1.0)
	_model.position.y = sin(_age * 3.0) * 0.04
	var player := world.focus if world != null else null
	var want := Vector3.ZERO
	if angry_left > 0.0 and player != null:
		angry_left -= delta
		var chest: Vector3 = player.global_position + Vector3.UP * 1.25
		var to := chest - global_position
		if _back_off > 0.0:
			_back_off -= delta
			want = -to.normalized() * ANGRY_SPEED * 0.6 + Vector3.UP * 1.5
		else:
			want = to.normalized() * ANGRY_SPEED
			if to.length() < STING_REACH:
				_sting(player, to)
		_face(to)
	else:
		var home := hive.global_position + Vector3.DOWN * 0.3 if is_instance_valid(hive) else global_position
		_wander_left -= delta
		if _wander_left <= 0.0:
			_wander_left = randf_range(1.0, 2.5)
			_wander = home + Vector3(randf_range(-2.2, 2.2), randf_range(-1.0, 0.8), randf_range(-2.2, 2.2))
		var to := _wander - global_position
		if to.length() > 0.2:
			want = to.normalized() * CALM_SPEED
			_face(to)
		if not is_instance_valid(hive) and angry_left <= 0.0:
			# No hive to go home to: drift off and go.
			queue_free()
			return
	velocity = velocity.move_toward(want, delta * 14.0)
	global_position += velocity * delta
	# A soft hum you only hear when a bee drifts close past you, like Minecraft's
	# bees; a little louder and quicker while it's chasing you.
	_buzz_left -= delta
	var angry := angry_left > 0.0
	if _buzz_left <= 0.0 and player != null and global_position.distance_to(player.global_position) < (6.0 if angry else 3.0):
		_buzz_left = randf_range(1.0, 1.5) if angry else randf_range(1.6, 3.0)
		Sound.play_near(&"bee_buzz", global_position, 7.0 if angry else 3.5, 3.0 if angry else 0.0, 0.06, 1.12 if angry else 1.0)


func _sting(player: Node3D, to: Vector3) -> void:
	var push := Vector3(to.x, 0, to.z).normalized() * 6.5
	if player.has_method("knock"):
		player.knock(push)
	Sound.play_near(&"bee_buzz", global_position, 6.0, 4.0, 0.05, 1.3)
	_back_off = 1.1
	stung.emit()



func _face(dir: Vector3) -> void:
	if Vector2(dir.x, dir.z).length() > 0.05:
		rotation.y = lerp_angle(rotation.y, atan2(-dir.x, -dir.z), 0.2)
