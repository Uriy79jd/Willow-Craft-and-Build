shader_type spatial;
// Leaf cards: our drawn leaf clumps with see-through gaps. Normals are bent
// outwards from the middle of the crown so the whole canopy shades softly, like a
// hand-painted tree, and the leaves sway a little in the breeze.
render_mode cull_disabled, depth_draw_opaque;

#include "res://shaders/foliage_push.gdshaderinc"

uniform sampler2D leaf_texture : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 tint : source_color = vec3(1.0);
uniform float alpha_cut = 0.42;
uniform float wind = 1.0;
uniform float translucency = 0.3;
// Bushes lean away when you walk through them (trees leave this at 0).
uniform float push = 0.0;

varying vec3 v_normal;

void vertex() {
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float sway = sin(TIME * 1.1 + world.x * 0.3 + world.z * 0.21) + 0.5 * sin(TIME * 2.3 + world.z * 0.5);
	float h = max(VERTEX.y - 1.2, 0.0);
	VERTEX.x += sway * 0.006 * h * wind;
	VERTEX.z += sway * 0.004 * h * wind;
	// Each clump flutters on its own.
	VERTEX += NORMAL * sin(TIME * 3.4 + world.x * 2.1 + world.y * 1.7 + world.z * 1.3) * 0.02 * wind * UV2.x;
	if (push > 0.0) {
		vec2 p = foliage_push(MODEL_MATRIX[3].xyz, 1.25);
		float h = clamp(VERTEX.y / 0.9, 0.0, 1.0);
		vec3 w = vec3(p.x, -length(p) * 0.35, p.y) * 0.28 * h * push;
		VERTEX += inverse(mat3(MODEL_MATRIX)) * w;
	}
	v_normal = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec4 t = texture(leaf_texture, UV);
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_cut;
	ALBEDO = t.rgb * tint * COLOR.rgb * mix(0.5, 1.0, COLOR.a);
	// Use the crown's bent normal on both sides of the card.
	NORMAL = normalize(v_normal);
	ROUGHNESS = 0.8;
	SPECULAR = 0.2;
	BACKLIGHT = ALBEDO * translucency;
}
