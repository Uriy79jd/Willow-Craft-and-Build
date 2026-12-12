shader_type spatial;
render_mode unshaded, cull_back, depth_draw_never, blend_mix;
// Cracks that spread over a block while you break it, darker as you go.

uniform float progress = 0.0;

varying vec3 local_pos;
varying vec3 local_normal;

void vertex() {
	local_pos = VERTEX;
	local_normal = NORMAL;
}

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

// Distance to the nearest edge of a jagged cell pattern: thin dark lines.
float cracks(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	float d1 = 8.0;
	float d2 = 8.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 g = vec2(float(x), float(y));
			vec2 o = vec2(hash(i + g), hash(i + g + 7.3));
			float d = length(g + o - f);
			if (d < d1) { d2 = d1; d1 = d; } else if (d < d2) { d2 = d; }
		}
	}
	return d2 - d1;
}

void fragment() {
	vec3 an = abs(local_normal);
	vec2 uv = an.y > 0.5 ? local_pos.xz : (an.x > 0.5 ? local_pos.zy : local_pos.xy);
	uv += 0.5;
	// Cracks start from the middle of the face and spread out.
	float reach = length(uv - 0.5) * 1.6;
	float line = 1.0 - smoothstep(0.02, 0.07, cracks(uv * 4.5));
	float shown = step(reach, progress * 1.25) * line;
	ALBEDO = vec3(0.08, 0.06, 0.05);
	ALPHA = shown * (0.45 + 0.35 * progress) + progress * 0.12;
}
