class_name MusicNotes
extends Node3D
## Little hand-drawn notes that drift up out of the speakers while a record is playing.

const TEX := preload("res://assets/fx_notes.png")
const TINTS := [Color(1.0, 0.97, 0.9), Color(1.0, 0.78, 0.6), Color(0.98, 0.72, 0.74), Color(0.72, 0.9, 0.86),
	Color(1.0, 0.9, 0.55)]
const LIFE := 2.6

var sources: Array = []      # speaker positions (world)
var playing := false
var _t := 0.0
var _next := 0
var _notes: Array = []       # [{sprite, age, base, drift, phase}]


func set_playing(on: bool, at: Array = []) -> void:
	playing = on
	if on:
		sources = []
		for p in at:
			sources.append(Vector3(p[0], p[1], p[2]))


func _process(delta: float) -> void:
	if playing and not sources.is_empty():
		_t -= delta
		if _t <= 0.0:
			_t = randf_range(0.28, 0.5)
			_spawn(sources[_next % sources.size()])
			_next += 1
	for n in _notes.duplicate():
		n.age += delta
		var a: float = n.age / LIFE
		if a >= 1.0:
			(n.sprite as Sprite3D).queue_free()
			_notes.erase(n)
			continue
		var s := n.sprite as Sprite3D
		var rise := 0.55 * a
		var sway := 0.06 * sin(n.phase + n.age * 3.2)
		s.position = n.base + Vector3(n.drift.x * a + sway, rise, n.drift.z * a)
		var pop := minf(1.0, n.age / 0.22)
		s.pixel_size = 0.00115 * (0.6 + 0.4 * pop) * (1.0 - 0.15 * a)
		s.rotation.z = 0.25 * sin(n.phase + n.age * 2.1)
		var col: Color = n.tint
		col.a = minf(1.0, n.age / 0.25) * (1.0 - smoothstep(0.65, 1.0, a))
		s.modulate = col


func _spawn(at: Vector3) -> void:
	var s := Sprite3D.new()
	s.texture = TEX
	s.region_enabled = true
	var k := randi() % 3
	s.region_rect = Rect2(k * 128, 0, 128, 128)
	s.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	s.shaded = false
	s.no_depth_test = false
	s.alpha_cut = SpriteBase3D.ALPHA_CUT_DISABLED
	s.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	s.pixel_size = 0.0004
	add_child(s)
	var ang := randf() * TAU
	var base := at + Vector3(randf_range(-0.05, 0.05), 0.0, randf_range(-0.03, 0.03))
	s.position = base
	_notes.append({"sprite": s, "age": 0.0, "base": base, "phase": ang, "tint": TINTS[randi() % TINTS.size()],
		"drift": Vector3(randf_range(-0.12, 0.12), 0.0, randf_range(0.05, 0.2))})
