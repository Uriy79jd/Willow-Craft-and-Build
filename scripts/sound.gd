extends Node
## Plays Willow's sound effects (made by tools/make_sounds.py). Each sound has
## a few versions and a touch of random pitch, so nothing repeats exactly.
##   Sound.block(&"stone", &"break", position)   # Minecraft-style block sounds
##   Sound.play(&"tree_fall", position)          # any other sound in the world
##   Sound.play_ui(&"ui_click")                  # flat, for menus
##
## Block sounds follow Minecraft's rules. Every material has a set of steps
## and a set of dig sounds:
##   break, place  the dig set, a little low (0.8 speed), full volume
##   hit           while you hold to break: the step set at half speed, quiet,
##                 every 0.2 s
##   step          the step set, quiet, every 1.7 blocks you walk
##   land          the step set a bit low, after a fall

const VOICES := 24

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
		# Like Minecraft: full volume close by, fading out to silence at 16 blocks.
		p.unit_size = 6.0
		p.max_distance = 16.0
		p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_LOGARITHMIC
		p.panning_strength = 0.7
		add_child(p)
		_pool.append(p)
	add_child(_ui)


## How each use of a block sound plays: [which set, speed, volume in dB].
const BLOCK_USES := {
	&"break": [&"dig", 0.8, 0.0],
	&"place": [&"dig", 0.8, -1.0],
	&"hit": [&"step", 0.5, -9.0],
	&"step": [&"step", 1.0, -11.0],
	&"land": [&"step", 0.75, -5.0],
}


func block(group: StringName, use: StringName, at: Vector3, volume_db := 0.0) -> void:
	var how: Array = BLOCK_USES.get(use, BLOCK_USES[&"step"])
	var set_name := StringName("%s_%s" % [group, how[0]])
	# Glass breaks with its own shatter; otherwise it sounds like stone.
	if group == &"glass":
		set_name = &"glass_dig" if use == &"break" else StringName("stone_" + String(how[0]))
	play(set_name, at, float(how[2]) + volume_db, 0.05, float(how[1]))


func play(name: StringName, at: Vector3, volume_db := 0.0, pitch_spread := 0.06, pitch := 1.0) -> void:
	var stream := _pick(name)
	if stream == null:
		return
	var p := _pool[_next]
	_next = (_next + 1) % _pool.size()
	p.stream = stream
	p.unit_size = 6.0
	p.max_distance = 16.0
	p.global_position = at
	p.volume_db = _volume.get(name, 0.0) + volume_db
	p.pitch_scale = pitch * (1.0 + randf_range(-pitch_spread, pitch_spread))
	p.play()


## A sound you only hear close up, fading to nothing by `reach` blocks, like
## a bee going past your ear.
func play_near(name: StringName, at: Vector3, reach: float, volume_db := 0.0, pitch_spread := 0.06, pitch := 1.0) -> void:
	play(name, at, volume_db, pitch_spread, pitch)
	var p := _pool[posmod(_next - 1, _pool.size())]
	if p.stream != null and p.playing:
		p.unit_size = reach * 0.25
		p.max_distance = reach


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
	if material in ["planks", "log"] or material.ends_with("_planks") or item_id in [&"crafting_table", &"countertop", &"drawers", &"door", &"door_open"]:
		return "wood"
	return "stone"


## The sound set of a ground block (TerrainGenerator.Block). Dirt sounds like
## gravel, the way Minecraft's does.
static func group_for_block(block: int) -> StringName:
	match block:
		TerrainGenerator.Block.GRASS, TerrainGenerator.Block.GRASS_GRAZED, TerrainGenerator.Block.GRASS_BALD:
			return &"grass"
		TerrainGenerator.Block.DIRT:
			return &"gravel"
		TerrainGenerator.Block.SNOW:
			return &"snow"
		TerrainGenerator.Block.SAND:
			return &"sand"
	return &"stone"


## The sound set of a held or placed item: ground blocks by what they place,
## building pieces by their material.
static func group_for_item(item_id: StringName) -> StringName:
	if TerrainGenerator.ITEM_BLOCKS.has(item_id):
		return group_for_block(TerrainGenerator.ITEM_BLOCKS[item_id])
	return StringName(family(item_id))
