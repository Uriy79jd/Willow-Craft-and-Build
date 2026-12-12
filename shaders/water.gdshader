shader_type spatial;
render_mode cull_disabled, depth_draw_always, specular_schlick_ggx;
// Calm, softly moving water: two drifting ripple layers, a gentle swell,
// clearer when you look straight down and bluer toward the horizon.

uniform vec3 shallow_color : source_color = vec3(0.47, 0.8, 0.82);
uniform vec3 deep_color : source_color = vec3(0.2, 0.46, 0.64);
uniform sampler2D ripples : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float ripple_scale = 0.045;
uniform float swell = 0.03;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX.y += (sin(world_pos.x * 0.35 + TIME * 0.9) + cos(world_pos.z * 0.28 + TIME * 0.7)) * swell;
}

void fragment() {
	vec2 uv = world_pos.xz * ripple_scale;
	vec3 n1 = texture(ripples, uv + vec2(TIME * 0.012, TIME * 0.007)).rgb;
	vec3 n2 = texture(ripples, uv * 1.8 + vec2(-TIME * 0.009, TIME * 0.015)).rgb;
	NORMAL_MAP = normalize(mix(n1, n2, 0.5));
	NORMAL_MAP_DEPTH = 0.35;
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = pow(1.0 - facing, 3.0);
	ALBEDO = mix(shallow_color, deep_color, 0.35 + fresnel * 0.65);
	ALPHA = mix(0.62, 0.94, fresnel);
	ROUGHNESS = 0.05;
	SPECULAR = 0.65;
}
