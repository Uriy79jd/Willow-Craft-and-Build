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

