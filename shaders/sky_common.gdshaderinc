// Shared by sky.gdshader (phones: clouds at quarter resolution) and
// sky_simple.gdshader (renderers without that pass).

uniform vec3 top_color : source_color = vec3(0.22, 0.45, 0.86);
uniform vec3 horizon_color : source_color = vec3(0.66, 0.82, 0.97);
uniform vec3 ground_color : source_color = vec3(0.5, 0.6, 0.66);
uniform vec3 cloud_lit : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 cloud_dark : source_color = vec3(0.56, 0.64, 0.78);
uniform float cloud_cover : hint_range(0.0, 1.0) = 0.46;
uniform float cloud_base = 150.0;
uniform float cloud_depth = 70.0;
uniform vec2 cloud_offset = vec2(0.0);
uniform float sun_size = 0.03;
// Set by the day cycle: where the sun is (the moon is opposite), and how
// far into night it is (0 day, 1 night) for the stars and moon.
uniform vec3 sun_vec = vec3(0.35, 0.8, 0.45);
uniform float night : hint_range(0.0, 1.0) = 0.0;
uniform float moon_size = 0.045;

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
	for (int i = 0; i < 4; i++) {
		v += noise(p) * a;
		p = p * 2.03 + vec2(17.1, 9.3);
		a *= 0.5;
	}
	return v;
}

// How much cloud there is at a point: a coverage map decides where clouds
// sit and how tall they get; each one has a flat base and a rounded, lumpy top.
float cloud_density(vec3 p) {
	vec2 q = p.xz * 0.0045 + cloud_offset;
	float cover = fbm(q) - (1.0 - cloud_cover);
	if (cover <= 0.0) {
		return 0.0;
	}
	float height = (p.y - cloud_base) / cloud_depth;
	// Taller in the middle of a cloud, with puffs on top.
	float puff = fbm(p.xz * 0.018 + vec2(p.y * 0.01, 3.0));
	float top = clamp(cover * 3.2, 0.0, 1.0) * (0.55 + puff * 0.7);
	float body = smoothstep(0.0, 0.08, height) * (1.0 - smoothstep(top - 0.25, top, height));
	return body * clamp(cover * 6.0, 0.0, 1.0);
}

vec4 clouds(vec3 d, vec3 sun_dir, vec3 sun_col) {
	if (d.y < 0.015) {
		return vec4(0.0);
	}
	float t0 = cloud_base / d.y;
	float t1 = (cloud_base + cloud_depth) / d.y;
	// Far away the layer is long and thin on screen: march less of it.
	t1 = min(t1, t0 + 600.0);
	const int STEPS = 18;
	float dt = (t1 - t0) / float(STEPS);
	float trans = 1.0;
	vec3 light = vec3(0.0);
	float jitter = hash(d.xz * 917.0) * dt;
	for (int i = 0; i < STEPS; i++) {
		vec3 p = d * (t0 + jitter + dt * float(i));
		float den = cloud_density(p);
		if (den > 0.01) {
			// Two short looks toward the sun: thick cloud in the way means shade.
			float shadow = cloud_density(p + sun_dir * 18.0) + cloud_density(p + sun_dir * 45.0) * 0.7;
			float lit = exp(-shadow * 1.6);
			float up = clamp((p.y - cloud_base) / cloud_depth, 0.0, 1.0);
			vec3 c = mix(cloud_dark, cloud_lit, clamp(lit * 0.75 + up * 0.35, 0.0, 1.0));
			c += sun_col * lit * 0.12;
			float a = 1.0 - exp(-den * dt * 0.09);
			light += c * a * trans;
			trans *= 1.0 - a;
			if (trans < 0.03) {
				break;
			}
		}
	}
	float alpha = 1.0 - trans;
	// Fade far clouds into the horizon haze.
	float fade = smoothstep(0.015, 0.14, d.y);
	return vec4(light / max(alpha, 0.001), alpha * fade);
}


// Stars: tiny points scattered over the dome, twinkle-free (no TIME, so the
// sky isn't redrawn every frame), brighter ones a little bigger and warmer.
vec3 stars(vec3 d) {
	if (d.y <= 0.0) {
		return vec3(0.0);
	}
	vec3 p = d * 180.0;
	vec3 cell = floor(p);
	vec3 f = fract(p) - 0.5;
	float h = hash(cell.xy + cell.z * 17.13);
	if (h < 0.965) {
		return vec3(0.0);
	}
	float h2 = hash(cell.yz * 3.7 + 11.0);
	vec3 off = vec3(h2, hash(cell.xz + 5.3), hash(cell.zy + 9.1)) - 0.5;
	float r = length(f - off * 0.6);
	float size = 0.08 + h2 * 0.12;
	float s = 1.0 - smoothstep(size * 0.3, size, r);
	vec3 tint = mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.92, 0.78), h2);
	return tint * s * (0.6 + h2 * 1.4) * smoothstep(0.0, 0.25, d.y);
}

// The whole sky behind the clouds: gradient, horizon haze, sun or moon glow,
// the sun's disc, and at night the moon and stars.
vec3 sky_color(vec3 d, vec3 light_dir, vec3 light_col) {
	float h = d.y;
	vec3 col = mix(horizon_color, top_color, pow(clamp(h, 0.0, 1.0), 0.6));
	// A thin bright band right on the horizon, like haze lit by the sun.
	col = mix(col, horizon_color * 1.08, exp(-abs(h) * 28.0) * 0.6);
	if (h < 0.0) {
		col = mix(horizon_color, ground_color, clamp(-h * 3.0, 0.0, 1.0));
	}
	col += stars(d) * night;
	float glow = max(dot(d, light_dir), 0.0);
	// Glow: a wide warm wash and a tighter halo (the bloom picks it up).
	col += light_col * (pow(glow, 6.0) * 0.12 + pow(glow, 60.0) * 0.35 + pow(glow, 600.0) * 0.8);
	vec3 sd = normalize(sun_vec);
	// The sun: a round disc with a soft rim, sinking out of sight below the horizon.
	float sun_ang = acos(clamp(dot(d, sd), -1.0, 1.0));
	float sun_show = smoothstep(-0.06, 0.02, sd.y) * smoothstep(-0.02, 0.01, h);
	col = mix(col, vec3(1.0, 0.97, 0.88) * 6.0, (1.0 - smoothstep(sun_size * 0.8, sun_size, sun_ang)) * sun_show);
	// The moon: a pale cream disc with soft grey patches, opposite the sun.
	vec3 md = -sd;
	float moon_ang = acos(clamp(dot(d, md), -1.0, 1.0));
	float moon_show = smoothstep(-0.06, 0.02, md.y) * smoothstep(-0.02, 0.01, h);
	float disc = 1.0 - smoothstep(moon_size * 0.85, moon_size, moon_ang);
	if (disc > 0.0) {
		vec3 side = normalize(cross(md, vec3(0.0, 1.0, 0.0)) + vec3(0.0001));
		vec3 upv = cross(side, md);
		vec2 uv = vec2(dot(d - md, side), dot(d - md, upv)) / moon_size;
		float patches = smoothstep(0.45, 0.75, noise(uv * 2.2 + 4.0));
		vec3 moon = mix(vec3(1.0, 0.97, 0.88), vec3(0.78, 0.78, 0.82), patches * 0.7) * 2.2;
		col = mix(col, moon, disc * moon_show);
	}
	col += vec3(0.6, 0.7, 1.0) * pow(max(dot(d, md), 0.0), 200.0) * 0.5 * moon_show * night;
	return col;
}
