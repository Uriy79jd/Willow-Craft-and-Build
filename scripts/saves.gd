extends Node
## Saved worlds and settings (autoload "Saves"), like Minecraft's world list.
## Each world lives in user://worlds/<id>/: info.json (name, mode, seed, when
## it was last played) and world.dat (the blocks you changed, water, what you
## built, felled trees, where you stand and what you carry).

const DIR := "user://worlds"
const SETTINGS := "user://settings.cfg"

## The world being played; "" for a quick test world that isn't saved.
var current_id := ""
## What to put back into the world when the game scene starts.
var pending: Dictionary = {}

var settings := {
	"sound_volume": 0.8,
	"look_sensitivity": 1.0,
	"tap_at_crosshair": true,
	## How far the world is drawn, in chunks of 16 blocks, like Minecraft.
	"render_distance": 5,
	## Who you play as: "boy" or "girl".
	"character": "boy",
}

const RENDER_DISTANCE_MIN := 2
const RENDER_DISTANCE_MAX := 32

## Sent whenever a setting changes, so an open world can follow along.
signal settings_changed


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(DIR)
	_load_settings()


# ------------------------------------------------------------- settings

func _load_settings() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS) == OK:
		for key: String in settings:
			settings[key] = cfg.get_value("settings", key, settings[key])
	apply_settings()


func save_settings() -> void:
	var cfg := ConfigFile.new()
	for key: String in settings:
		cfg.set_value("settings", key, settings[key])
	cfg.save(SETTINGS)
	apply_settings()


func apply_settings() -> void:
	var v: float = settings["sound_volume"]
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(v, 0.001)))
	AudioServer.set_bus_mute(0, v <= 0.001)
	Game.tap_at_crosshair = settings["tap_at_crosshair"]
	settings["render_distance"] = clampi(int(settings["render_distance"]), RENDER_DISTANCE_MIN, RENDER_DISTANCE_MAX)
	settings_changed.emit()


# --------------------------------------------------------------- worlds

## Every saved world, newest played first: [{ id, name, mode, seed, played }].
func list_worlds() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var dir := DirAccess.open(DIR)
	if dir == null:
		return out
	for id in dir.get_directories():
		var text := FileAccess.get_file_as_string("%s/%s/info.json" % [DIR, id])
		var info: Variant = JSON.parse_string(text)
		if info is Dictionary:
			(info as Dictionary)["id"] = id
			out.append(info)
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return float(a.get("played", 0)) > float(b.get("played", 0)))
	return out


func next_world_name() -> String:
	var names := {}
	for w in list_worlds():
		names[w.get("name", "")] = true
	var n := 1
	while names.has("My World %d" % n if n > 1 else "My World"):
		n += 1
	return "My World %d" % n if n > 1 else "My World"


## Makes a new world and gets it ready to play.
func create_world(world_name: String, mode: int) -> String:
	var id := "w%d_%d" % [int(Time.get_unix_time_from_system()), randi() % 10000]
	DirAccess.make_dir_recursive_absolute("%s/%s" % [DIR, id])
	var info := {
		"name": world_name.strip_edges() if world_name.strip_edges() != "" else next_world_name(),
		"mode": mode, "seed": randi() % 1_000_000,
		"created": Time.get_unix_time_from_system(), "played": Time.get_unix_time_from_system(),
	}
	_write_info(id, info)
	_start(id, info, {})
	return id


## Gets a saved world ready to play (the game scene then puts it back).
func open_world(id: String) -> bool:
	var info: Variant = JSON.parse_string(FileAccess.get_file_as_string("%s/%s/info.json" % [DIR, id]))
	if not info is Dictionary:
		return false
	var data := {}
	var path := "%s/%s/world.dat" % [DIR, id]
	if FileAccess.file_exists(path):
		var f := FileAccess.open(path, FileAccess.READ)
		var loaded: Variant = f.get_var()
		if loaded is Dictionary:
			data = loaded
	_start(id, info, data)
	return true


func delete_world(id: String) -> void:
	var path := "%s/%s" % [DIR, id]
	var dir := DirAccess.open(path)
	if dir:
		for file in dir.get_files():
			dir.remove(file)
	DirAccess.remove_absolute(path)


func _start(id: String, info: Dictionary, data: Dictionary) -> void:
	current_id = id
	pending = data
	Game.world_seed = int(info.get("seed", 1))
	Game.reset_for_world(int(data.get("mode", info.get("mode", 0))), data.get("inventory", {}), data.get("hotbar", []))


func _write_info(id: String, info: Dictionary) -> void:
	var f := FileAccess.open("%s/%s/info.json" % [DIR, id], FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(info, "\t"))


## Saves the world being played. `state` comes from the game scene.
func save_current(state: Dictionary) -> void:
	if current_id == "":
		return
	var info_path := "%s/%s/info.json" % [DIR, current_id]
	var info: Variant = JSON.parse_string(FileAccess.get_file_as_string(info_path))
	if not info is Dictionary:
		return
	info["mode"] = Game.mode
	info["played"] = Time.get_unix_time_from_system()
	_write_info(current_id, info)
	state["mode"] = Game.mode
	state["inventory"] = Game.inventory.duplicate()
	state["hotbar"] = Array(Game.hotbar)
	# Write to a new file first, so a crash mid-save never loses the world.
	var path := "%s/%s/world.dat" % [DIR, current_id]
	var f := FileAccess.open(path + ".tmp", FileAccess.WRITE)
	if f == null:
		return
	f.store_var(state)
	f.close()
	DirAccess.rename_absolute(path + ".tmp", path)
