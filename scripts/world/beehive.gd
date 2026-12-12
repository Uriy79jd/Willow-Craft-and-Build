class_name Beehive
extends StaticBody3D
## A hive hanging in a tree. Hit it and it drops to the ground, and its bees
## get angry and chase you. Hit it again on the ground to break it up.

var key := ""
var critters: Critters
var bees: Array = []
var fallen := false
var _model: Node3D


func _ready() -> void:
	collision_layer = 16
	collision_mask = 0
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(0.42, 0.46, 0.42)
	shape.shape = box
	shape.position.y = 0.2
	add_child(shape)
	_model = load_model("beehive")
	if _model != null:
		add_child(_model)
		# Hanging by its twig: the twig's top sits at our origin.
		_model.position.y = -0.55
		shape.position.y = -0.35


static func load_model(name: String) -> Node3D:
	var path := "res://models/critters/%s.glb" % name
	if not ResourceLoader.exists(path):
		return null
	var scene: Node3D = (load(path) as PackedScene).instantiate()
	for mesh: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		for i in mesh.mesh.get_surface_count():
			var mat := mesh.mesh.surface_get_material(i)
			mesh.set_surface_override_material(i, CharacterModel.material(mat.resource_name if mat != null else ""))
	return scene


func bees_angry() -> bool:
	for b in bees:
		if is_instance_valid(b) and (b as Bee).angry_left > 0.0:
			return true
	return false


## A hit from the player.
func hurt(_damage: float, from: Vector3) -> bool:
	if fallen:
		Debris.burst(get_parent(), global_position + Vector3.UP * 0.1, &"", 18, Color(0.88, 0.68, 0.28))
		Sound.play(&"wood_dig", global_position, 0.0, 0.06, 1.2)
		remove()
		return true
	fall(from)
	return true


## Drops to the ground. With from set (the player hit it), the bees get angry.
func fall(from: Variant) -> void:
	if fallen:
		return
	fallen = true
	if critters != null:
		critters.hive_knocked(self)
	var ground := global_position.y - 4.0
	var w: World = critters.world if critters != null else null
	if w != null:
		ground = w.ground_y(global_position) + 0.55
	var drop := create_tween()
	drop.tween_property(self, "global_position:y", ground, 0.5).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
	drop.tween_property(_model, "rotation:z", deg_to_rad(25.0), 0.15)
	drop.tween_callback(func() -> void:
		Sound.play(&"wood_step", global_position, 0.0, 0.05, 0.8)
		Debris.burst(get_parent(), global_position, &"", 10, Color(0.88, 0.68, 0.28)))
	if from != null:
		for b in bees:
			if is_instance_valid(b):
				(b as Bee).anger()


## Takes the hive and its calm bees away (angry ones keep chasing).
func remove() -> void:
	for b in bees:
		if is_instance_valid(b) and (b as Bee).angry_left <= 0.0:
			b.queue_free()
		elif is_instance_valid(b):
			(b as Bee).hive = null
	queue_free()
