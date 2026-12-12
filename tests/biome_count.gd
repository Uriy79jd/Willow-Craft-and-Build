extends SceneTree
## Counts the kinds of land over a big square and saves a little map of them.
##   godot --headless --script tests/biome_count.gd -- [map.png]

const COLORS := {
	"ocean": Color("2f6fa8"), "beach": Color("e8d9a0"), "island": Color("f2c14e"),
	"plains": Color("a8d46f"), "meadow": Color("6fb552"), "forest": Color("2f7a3a"),
	"mountains": Color("9a9a9a"),
}

func _init() -> void:
	var gen := TerrainGenerator.new(4242)
	var counts := {}
	var size := 240
	var img := Image.create(size, size, false, Image.FORMAT_RGB8)
	for zi in size:
		for xi in size:
			var n := gen.land_name(xi * 12.0 - 1440.0, zi * 12.0 - 1440.0)
			counts[n] = counts.get(n, 0) + 1
			img.set_pixel(xi, zi, COLORS[n])
	print(counts)
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		img.resize(size * 3, size * 3, Image.INTERPOLATE_NEAREST)
		img.save_png(args[0])
	quit()
