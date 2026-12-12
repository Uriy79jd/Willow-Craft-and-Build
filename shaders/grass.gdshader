shader_type spatial;
// Grass tufts on top of grass blocks: our own blades, lit like the ground they
// grow from so they blend in. They sway in the breeze and lean away when you
// walk through them, then settle back.
// The mesh gives UV.y = how far up the blade (0 root, 1 tip), UV2.x = shade.
// Each tuft's colour comes from INSTANCE_CUSTOM (dry to lush, like the block).
render_mode cull_disabled, world_vertex_coords, specular_disabled;

#include "res://shaders/foliage_push.gdshaderinc"

uniform vec3 grass_color : source_color = vec3(0.47, 0.67, 0.33);
uniform float wind = 1.0;

varying vec3 v_tint;
varying vec3 v_up;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float t = UV.y;
	float bend = t * t;
	float s = sin(TIME * 1.7 + VERTEX.x * 0.6 + VERTEX.z * 0.45) + 0.4 * sin(TIME * 3.1 + VERTEX.z * 1.3 + VERTEX.x * 0.2);
	vec2 off = vec2(s * 0.045, s * 0.03) * wind * bend;
	vec2 push = foliage_push(root, 0.95);
	off += push * 0.34 * bend;
	VERTEX.xz += off;
	VERTEX.y -= length(push) * 0.16 * bend;
	// Shade like the ground below so tufts don't stand out.
	NORMAL = vec3(0.0, 1.0, 0.0);
	v_tint = INSTANCE_CUSTOM.rgb * UV2.x;
	v_up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
}

void fragment() {
	ALBEDO = grass_color * v_tint;
	// Both sides of a blade face up, so the back of a blade is never dark.
	NORMAL = v_up;
	ROUGHNESS = 0.9;
	BACKLIGHT = ALBEDO * 0.25;
}
