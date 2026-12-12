shader_type spatial;
// Grass and flowers (see Plants): our own blades, petals and stems, lit like
// the ground they grow from so they blend in. They sway in the breeze and lean
// away when you walk through, then settle back.
// Colour comes from the mesh: UV2 = (red, green), UV.x = blue. UV.y is how
// much a point bends (0 at the root, more the higher up a plant it sits).
// INSTANCE_CUSTOM tints grass dry to lush to match its block (white = none).
render_mode cull_disabled, world_vertex_coords, specular_disabled;

#include "res://shaders/foliage_push.gdshaderinc"

uniform float wind = 1.0;

varying vec3 v_col;
varying vec3 v_up;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float bend = pow(UV.y, 1.4);
	float s = sin(TIME * 1.7 + VERTEX.x * 0.6 + VERTEX.z * 0.45) + 0.4 * sin(TIME * 3.1 + VERTEX.z * 1.3 + VERTEX.x * 0.2);
	vec2 off = vec2(s * 0.07, s * 0.045) * wind * bend;
	vec2 push = foliage_push(root, 0.95);
	off += push * 0.6 * bend;
	VERTEX.xz += off;
	VERTEX.y -= length(push) * 0.28 * bend;
	NORMAL = vec3(0.0, 1.0, 0.0);
	vec3 tint = INSTANCE_CUSTOM.rgb;
	if (dot(tint, tint) < 0.0001) {
		tint = vec3(1.0);
	}
	// Colours are picked by eye (sRGB); light works in linear.
	v_col = pow(vec3(UV2.x, UV2.y, UV.x), vec3(2.2)) * tint;
	v_up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
}

void fragment() {
	ALBEDO = v_col;
	// Both sides of a blade or petal face up, so the back is never dark.
	NORMAL = v_up;
	ROUGHNESS = 0.9;
	BACKLIGHT = ALBEDO * 0.3;
}
