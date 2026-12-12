shader_type spatial;
// Our own glass: tinted, clear when you look straight through it and more
// reflective at a glancing angle (fresnel), with a faint diagonal shine.
render_mode blend_mix, cull_back, depth_draw_opaque, specular_schlick_ggx;

uniform vec4 tint : source_color = vec4(0.86, 0.95, 1.0, 1.0);
uniform float clarity : hint_range(0.0, 1.0) = 0.22;
uniform float shine : hint_range(0.0, 1.0) = 0.35;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fres = pow(1.0 - facing, 3.0);
	float d = fract((world_pos.x + world_pos.y * 0.9 + world_pos.z) * 0.5);
	float streak = smoothstep(0.06, 0.0, abs(d - 0.32)) * 0.7 + smoothstep(0.025, 0.0, abs(d - 0.42)) * 0.5;
	vec3 col = mix(pow(tint.rgb, vec3(1.35)), vec3(1.0), streak * shine + fres * 0.15);
	ALBEDO = col;
	ALPHA = clamp(clarity * 1.55 + fres * 0.4 + streak * shine * 0.2, 0.0, 0.92);
	ROUGHNESS = 0.04;
	SPECULAR = 0.9;
	METALLIC = 0.0;
	RIM = 0.3;
	RIM_TINT = 0.8;
}
