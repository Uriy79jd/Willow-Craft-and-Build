class_name Debris
extends CPUParticles3D
## Little crumbs that burst out of a block as it breaks, like Minecraft's,
## coloured like the block (taken from its inventory picture).

static var _colours := {}


## colour: use this instead of the item's (a puff of white when an animal goes).
static func burst(parent: Node, at: Vector3, item: StringName, count := 16, colour := Color(0, 0, 0, 0)) -> void:
	var d := Debris.new()
	d.amount = count
	d.one_shot = true
	d.explosiveness = 0.95
	d.lifetime = 0.75
	d.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	d.emission_box_extents = Vector3(0.32, 0.32, 0.32)
	d.direction = Vector3.UP
	d.spread = 75.0
	d.initial_velocity_min = 1.2
	d.initial_velocity_max = 3.0
	d.gravity = Vector3(0, -14.0, 0)
	d.scale_amount_min = 0.6
	d.scale_amount_max = 1.2
	d.angular_velocity_min = -360.0
	d.angular_velocity_max = 360.0
	var box := BoxMesh.new()
	box.size = Vector3.ONE * 0.075
	d.mesh = box
	var m := StandardMaterial3D.new()
	m.vertex_color_use_as_albedo = true
	m.roughness = 0.9
	d.material_override = m
	var c := colour if colour.a > 0.0 else colour_of(item)
	var ramp := Gradient.new()
	ramp.set_color(0, c.darkened(0.25))
	ramp.set_color(1, c.lightened(0.15))
	d.color_initial_ramp = ramp
	d.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(d)
	d.global_position = at
	d.emitting = true
	d.finished.connect(d.queue_free)


## The average colour of an item's picture (cached).
static func colour_of(item: StringName) -> Color:
	if _colours.has(item):
		return _colours[item]
	var c := Color(0.55, 0.42, 0.3)
	var tex := Items.icon(item)
	if tex != null:
		var img := tex.get_image()
		if img != null:
			if img.is_compressed():
				img.decompress()
			img.resize(16, 16, Image.INTERPOLATE_BILINEAR)
			var sum := Color(0, 0, 0, 0)
			var n := 0.0
			for y in 16:
				for x in 16:
					var p := img.get_pixel(x, y)
					if p.a > 0.5:
						sum += p
						n += 1.0
			if n > 0.0:
				c = Color(sum.r / n, sum.g / n, sum.b / n)
	_colours[item] = c
	return c
