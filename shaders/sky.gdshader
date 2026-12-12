shader_type sky;
// Our own soft painted sky: a warm horizon fading to blue, a gentle sun glow and
// puffy clouds. No TIME here, so the phone doesn't redraw the sky lighting every frame.

uniform vec3 top_color : source_color = vec3(0.36, 0.58, 0.86);
uniform vec3 horizon_color : source_color = vec3(0.9, 0.88, 0.84);
uniform vec3 ground_color : source_color = vec3(0.56, 0.6, 0.54);
uniform vec3 cloud_color : source_color = vec3(1.0, 0.98, 0.95);
uniform vec3 cloud_shade : source_color = vec3(0.74, 0.77, 0.86);
uniform float cloud_cover : hint_range(0.0, 1.0) = 0.48;
uniform vec2 cloud_offset = vec2(0.0);

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 5; i++) {
		v += noise(p) * a;
		p = p * 2.03 + vec2(1.7, 9.2);
		a *= 0.5;
	}
	return v;
}

void sky() {
	vec3 d = EYEDIR;
	float h = d.y;
	vec3 col = mix(horizon_color, top_color, pow(clamp(h, 0.0, 1.0), 0.5));
	if (h < 0.0) {
		col = mix(horizon_color, ground_color, clamp(-h * 4.0, 0.0, 1.0));
	}
	float sun = dot(d, LIGHT0_DIRECTION);
	vec3 sun_col = LIGHT0_COLOR * LIGHT0_ENERGY;
	col += sun_col * (smoothstep(0.9990, 0.9994, sun) * 3.0 + pow(max(sun, 0.0), 48.0) * 0.22 + pow(max(sun, 0.0), 6.0) * 0.06);
	if (h > 0.0 && !AT_CUBEMAP_PASS) {
		vec2 uv = d.xz / (h + 0.15) * 1.1 + cloud_offset;
		float n = fbm(uv);
		float c = smoothstep(1.0 - cloud_cover, 1.12 - cloud_cover, n);
		// Clouds are lit on the side facing the sun.
		vec2 toward = normalize(LIGHT0_DIRECTION.xz + vec2(0.0001)) * 0.08;
		float lit = clamp((n - fbm(uv + toward)) * 4.0 + 0.55, 0.0, 1.0);
		vec3 cc = mix(cloud_shade, cloud_color, lit);
		c *= smoothstep(0.0, 0.15, h);
		col = mix(col, cc, c * 0.95);
	}
	COLOR = col;
}
