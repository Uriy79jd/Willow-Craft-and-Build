extends Node
## Global game state: the clock, Juniper's needs and her coins.
## One game minute passes per real second at 1x speed.

signal needs_changed
signal time_changed
signal coins_changed

const NEED_NAMES := ["hunger", "energy", "comfort", "fun"]
const NEED_LABELS := {"hunger": "Hunger", "energy": "Energy", "comfort": "Comfort", "fun": "Fun"}
## How much each need drops per game hour while nothing fills it.
const DECAY_PER_HOUR := {"hunger": 6.0, "energy": 4.0, "comfort": 3.0, "fun": 5.0}
const SPEEDS := [0.0, 1.0, 3.0, 8.0]

var needs := {"hunger": 72.0, "energy": 80.0, "comfort": 65.0, "fun": 55.0}
var minutes := 8.0 * 60.0  # minutes since day 1 started
var speed_index := 1
var coins := 2500
## Which lot on the island is open, and whether to go straight into build mode there.
var current_lot := "juniper"
var edit_on_arrive := false
var island := {"bulldozed": []}   # saved island state
var _last_whole_minute := -1


func _ready() -> void:
	if FileAccess.file_exists("user://island.json"):
		var d = JSON.parse_string(FileAccess.get_file_as_string("user://island.json"))
		if typeof(d) == TYPE_DICTIONARY:
			island = d


func save_island() -> void:
	var f := FileAccess.open("user://island.json", FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(island))


func is_bulldozed(lot: String) -> bool:
	return lot in island.get("bulldozed", [])


func bulldoze(lot: String) -> void:
	if not is_bulldozed(lot):
		island.bulldozed.append(lot)
	# everything built on the lot goes with the house
	DirAccess.remove_absolute(ProjectSettings.globalize_path("user://house_%s.json" % lot))
	save_island()


func unbulldoze(lot: String) -> void:
	island.bulldozed.erase(lot)
	save_island()


func _process(delta: float) -> void:
	var game_minutes: float = delta * SPEEDS[speed_index]
	if game_minutes <= 0.0:
		return
	minutes += game_minutes
	for n in NEED_NAMES:
		needs[n] = clampf(needs[n] - DECAY_PER_HOUR[n] * game_minutes / 60.0, 0.0, 100.0)
	needs_changed.emit()
	var whole := int(minutes)
	if whole != _last_whole_minute:
		_last_whole_minute = whole
		time_changed.emit()


func game_minutes_for(delta: float) -> float:
	return delta * SPEEDS[speed_index]


func apply_effects(effects: Dictionary, game_minutes: float) -> void:
	# effects are per game hour, on top of the normal decay
	for n in effects:
		if needs.has(n):
			needs[n] = clampf(needs[n] + float(effects[n]) * game_minutes / 60.0, 0.0, 100.0)
	needs_changed.emit()


func add_coins(amount: int) -> void:
	coins = max(0, coins + amount)
	coins_changed.emit()


func set_speed(i: int) -> void:
	speed_index = clampi(i, 0, SPEEDS.size() - 1)
	time_changed.emit()


func mood() -> float:
	var total := 0.0
	var lowest := 100.0
	for n in NEED_NAMES:
		total += needs[n]
		lowest = minf(lowest, needs[n])
	# one very low need drags the whole mood down
	return clampf(total / NEED_NAMES.size() * 0.7 + lowest * 0.3, 0.0, 100.0)


func day() -> int:
	return int(minutes / 1440.0) + 1


func clock_text() -> String:
	var m := int(minutes) % 1440
	var h := m / 60
	var mm := m % 60
	var suffix := "AM" if h < 12 else "PM"
	var h12 := h % 12
	if h12 == 0:
		h12 = 12
	return "Day %d  ·  %d:%02d %s" % [day(), h12, mm, suffix]


func hour_of_day() -> float:
	return fmod(minutes, 1440.0) / 60.0
