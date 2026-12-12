shader_type spatial;
render_mode cull_disabled, depth_draw_always, specular_schlick_ggx;
// Clear, bright water like Minecraft with a shader pack: see-through turquoise
// in the shallows, deepening to blue, with sunlight rippling over the bottom
// (caustics), soft ripples on top and a bright glint from the sun.
// How deep the water is under each point comes baked into COLOR.r (0..1 of
// DEPTH_MAX blocks), which works the same on every renderer and costs nothing.

uniform vec3 shallow_color : source_color = vec3(0.1, 0.78, 0.8);
uniform vec3 deep_color : source_color = vec3(0.03, 0.24, 0.55);
uniform sampler2D ripples : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float ripple_scale = 0.045;
uniform float swell = 0.025;
uniform float depth_scale = 4.0;
uniform float caustic_strength = 0.6;
const float DEPTH_MAX = 12.0;

varying vec3 world_pos;
varying float depth;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	depth = COLOR.r * DEPTH_MAX;
	VERTEX.y += (sin(world_pos.x * 0.35 + TIME * 0.9) + cos(world_pos.z * 0.28 + TIME * 0.7)) * swell;
}

vec2 hash2(vec2 p) {
	p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
	return fract(sin(p) * 43758.5453);
}

// A web of light: the edges between drifting cells, which is how sunlight
// bunches up after passing through a wavy surface.
float web(vec2 p, float t) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	float f1 = 8.0;
	float f2 = 8.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 g = vec2(float(x), float(y));
			vec2 h = hash2(i + g);
			vec2 o = 0.5 + 0.4 * sin(t + 6.2831 * h);
			float d = length(g + o - f);
			if (d < f1) {
				f2 = f1;
				f1 = d;
			} else if (d < f2) {
				f2 = d;
			}
		}
	}
	return 1.0 - smoothstep(0.0, 0.18, f2 - f1);
}

void fragment() {
	vec2 uv = world_pos.xz * ripple_scale;
	vec3 n1 = texture(ripples, uv + vec2(TIME * 0.012, TIME * 0.007)).rgb;
	vec3 n2 = texture(ripples, uv * 1.8 + vec2(-TIME * 0.009, TIME * 0.015)).rgb;
	NORMAL_MAP = normalize(mix(n1, n2, 0.5));
	NORMAL_MAP_DEPTH = 0.3;

	// Looking in at a slant the light travels further through the water.
	vec3 ray = normalize(world_pos - CAMERA_POSITION_WORLD);
	float slant = 1.0 / max(abs(ray.y), 0.25);
	float thickness = depth * slant;
	float deep = 1.0 - exp(-thickness / depth_scale);

	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = pow(1.0 - facing, 4.0);
	ALBEDO = mix(shallow_color, deep_color, deep);
	ALPHA = clamp(mix(0.38, 0.93, deep) + fresnel * 0.45, 0.0, 0.97);
	ROUGHNESS = 0.03;
	SPECULAR = 0.75;

	// Rippling light on the bottom, seen through the surface where the bottom
	// would be, fading as the water deepens.
	if (FRONT_FACING) {
		vec2 bottom = world_pos.xz + ray.xz * depth / max(abs(ray.y), 0.25);
		float t = TIME * 0.9;
		float c = web(bottom * 0.9, t) * 0.65 + web(bottom * 1.7 + 3.7, t * 1.3) * 0.35;
		float fade = exp(-depth / 3.5) * (1.0 - fresnel) * smoothstep(0.0, 0.6, depth);
		EMISSION = vec3(0.8, 1.0, 0.95) * c * caustic_strength * fade;
	}
}
