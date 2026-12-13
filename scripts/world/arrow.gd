class_name Arrow
extends Node3D
## A skeleton's arrow, flying the Minecraft way: it leaves the bow at about
## 1.6 blocks a tick, drops under gravity, slows a little in the air, points
## along its flight, and sticks into whatever it hits (for a while). Hitting
## you hurts and pushes you back.

const SPEED := 30.0
const GRAVITY := 20.0          # 0.05 blocks per tick, every tick
const DRAG_PER_TICK := 0.99
const STUCK_TIME := 12.0
const LIFE := 8.0

var vitals: Vitals
var player: Player
var shooter: Node
var damage := 3
var velocity := Vector3.ZERO
var _stuck := -1.0
var _age := 0.0
var _model: Node3D

## The arrow model lies corner to corner in its picture (tip up and to the
## right); this turns it to point straight down -Z.
static var _point_basis := Basis()
static var _basis_ready := false


func launch(from: Vector3, start_velocity: Vector3, hurt: int) -> void:
	global_position = from
	velocity = start_velocity
	damage = hurt
	_face()


func _ready() -> void:
	if not _basis_ready:
		_basis_ready = true
		var along := Vector3(0.47, 0.47, 0.0).normalized()
		# Rotate "along" onto -Z.
		var axis := along.cross(Vector3.FORWARD)
		var angle := along.angle_to(Vector3.FORWARD)
		_point_basis = Basis(axis.normalized(), angle) if axis.length() > 0.001 else Basis()
	var holder := Node3D.new()
	add_child(holder)
	var path := "res://models/items/arrow.glb"
	if ResourceLoader.exists(path):
		_model = (load(path) as PackedScene).instantiate()
		holder.add_child(_model)
		_model.basis = _point_basis
		_model.scale = Vector3.ONE * 1.1
		# Centre it on the shaft's middle.
		_model.position = _point_basis * Vector3(0.0, -0.3, 0.0) * 1.1


func _physics_process(delta: float) -> void:
	_age += delta
	if _stuck >= 0.0:
		_stuck += delta
		if _stuck > STUCK_TIME:
			queue_free()
		return
	if _age > LIFE:
		queue_free()
		return
	velocity.y -= GRAVITY * delta
	velocity *= pow(DRAG_PER_TICK, delta * 20.0)
	var from := global_position
	var to := from + velocity * delta
	var query := PhysicsRayQueryParameters3D.create(from, to, 1 | 2 | 4 | 8)
	if shooter != null and is_instance_valid(shooter) and shooter is CollisionObject3D:
		query.exclude = [(shooter as CollisionObject3D).get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty() and player != null:
		# The player's body: a simple check along the line, since its capsule
		# is on its own layer.
		hit = _hits_player(from, to)
	if hit.is_empty():
		global_position = to
		_face()
		return
	var target: Object = hit.get("collider")
	if target == player and player != null:
		if vitals != null:
			vitals.damage(float(damage), from - velocity.normalized() * 2.0, "was shot by a skeleton")
		Sound.play(&"arrow_hit", hit["position"], 0.0, 0.1)
		queue_free()
		return
	if target != null and target.has_method("hurt") and target != shooter:
		target.hurt(float(damage), from)
		queue_free()
		return
	# Stuck in the ground or a wall, a little way in.
	global_position = (hit["position"] as Vector3) + velocity.normalized() * 0.12
	_stuck = 0.0
	Sound.play(&"arrow_hit", hit["position"], -3.0, 0.1)


func _hits_player(from: Vector3, to: Vector3) -> Dictionary:
	var base := player.global_position
	var box := AABB(base - Vector3(0.35, 0.0, 0.35), Vector3(0.7, 1.85, 0.7))
	var t: Variant = box.intersects_segment(from, to)
	if t == null:
		return {}
	return { "collider": player, "position": t }


func _face() -> void:
	if velocity.length() < 0.01:
		return
	var d := velocity.normalized()
	global_basis = Basis.looking_at(d, Vector3.UP if absf(d.y) < 0.99 else Vector3.BACK)
