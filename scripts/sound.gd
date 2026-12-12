extends Node
## Plays Willow's sound effects (made by tools/make_sounds.py). Each sound has
## a few versions and a touch of random pitch, so nothing repeats exactly.
##   Sound.play(&"wood_place", position)    # in the world, quieter far away
##   Sound.play_ui(&"ui_click")             # flat, for menus

const VOICES := 16

var _streams := {}          # name -> Array[AudioStream]
var _volume := {}           # name -> dB
var _pool: Array[AudioStreamPlayer3D] = []
var _next := 0
var _ui := AudioStreamPlayer.new()


func _ready() -> void:
	var file := FileAccess.open("res://sounds/manifest.json", FileAccess.READ)
	if file == null:
		push_warning("No sounds/manifest.json; the game will be silent.")
		return
	var manifest: Dictionary = JSON.parse_string(file.get_as_text())
	for name: String in manifest:
		var list: Array[AudioStream] = []
		for f: String in manifest[name]["files"]:
			var stream: AudioStream = load("res://sounds/" + f)
			if stream != null:
				list.append(stream)
		_streams[StringName(name)] = list
		_volume[StringName(name)] = float(manifest[name].get("volume_db", 0.0))
	for i in VOICES:
		var p := AudioStreamPlayer3D.new()
		p.unit_size = 4.0
		p.max_distance = 40.0
		p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
		add_child(p)
		_pool.append(p)
	add_child(_ui)


func play(name: StringName, at: Vector3, volume_db := 0.0, pitch_spread := 0.06) -> void:
	var stream := _pick(name)
	if stream == null:
		return
	var p := _pool[_next]
	_next = (_next + 1) % _pool.size()
	p.stream = stream
	p.global_position = at
	p.volume_db = _volume.get(name, 0.0) + volume_db
	p.pitch_scale = 1.0 + randf_range(-pitch_spread, pitch_spread)
	p.play()


func play_ui(name: StringName, volume_db := 0.0) -> void:
	var stream := _pick(name)
	if stream == null:
		return
	_ui.stream = stream
	_ui.volume_db = _volume.get(name, 0.0) + volume_db
	_ui.pitch_scale = 1.0 + randf_range(-0.03, 0.03)
	_ui.play()


func _pick(name: StringName) -> AudioStream:
	var list: Array = _streams.get(name, [])
	return list[randi() % list.size()] if not list.is_empty() else null


## Which family of sounds a placed piece or furniture makes.
static func family(item_id: StringName) -> String:
	var info := Items.get_item(item_id)
	var material := String(info.get("material", ""))
	if material.begins_with("glass"):
		return "glass"
	if material == "planks" or item_id in [&"crafting_table", &"countertop", &"drawers", &"door", &"door_open"]:
		return "wood"
	return "stone"


## Footstep sound for a ground block (TerrainGenerator.Block).
static func step_for_block(block: int) -> StringName:
	match block:
		TerrainGenerator.Block.GRASS:
			return &"step_grass"
		TerrainGenerator.Block.DIRT, TerrainGenerator.Block.SNOW:
			return &"step_soil"
		TerrainGenerator.Block.SAND:
			return &"step_sand"
	return &"step_stone"
