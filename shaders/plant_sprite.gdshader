shader_type spatial;
// Grass, flowers and saplings drawn as two crossed pixel pictures, like
// Minecraft's plants. They sway in the breeze and lean away when you walk
// through. UV.y runs 0 at the top of the picture to 1 at the root.
// INSTANCE_CUSTOM tints grass dry to lush to match its block (white = none).
render_mode cull_disabled, world_vertex_coords, specular_disabled;

#include "res://shaders/foliage_push.gdshaderinc"

uniform sampler2D sprite : source_color, filter_linear_mipmap, repeat_disable;
uniform float wind = 1.0;
uniform float tall = 1.0;

varying vec3 v_tint;
varying vec3 v_up;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float bend = pow(clamp((VERTEX.y - root.y) / tall, 0.0, 1.0), 1.4) * tall;
	float s = sin(TIME * 1.7 + root.x * 0.6 + root.z * 0.45) + 0.4 * sin(TIME * 3.1 + root.z * 1.3 + root.x * 0.2);
	vec2 off = vec2(s * 0.06, s * 0.04) * wind * bend;
	vec2 push = foliage_push(root, 0.95);
	off += push * 0.6 * bend;
	VERTEX.xz += off;
	VERTEX.y -= length(push) * 0.28 * bend;
	vec3 tint = INSTANCE_CUSTOM.rgb;
	if (dot(tint, tint) < 0.0001) {
		tint = vec3(1.0);
	}
	v_tint = tint;
	v_up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
}

void fragment() {
	vec4 t = texture(sprite, UV);
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	// A touch darker toward the root, like light in a meadow.
	ALBEDO = t.rgb * v_tint * mix(1.0, 0.78, UV.y);
	// Lit like the ground it grows from, whichever way you look at it.
	NORMAL = v_up;
	ROUGHNESS = 0.9;
	BACKLIGHT = ALBEDO * 0.3;
}
